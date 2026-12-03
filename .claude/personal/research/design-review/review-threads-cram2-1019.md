# Upstream pull request: #1019 [KRROODSpatialMath] spaces, frames, points, space maps and how changes act on values, with SemDT's spatial types implementing them

https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019

## Checks: success (55/56 passed)

- **deploy-all-docs** — skipped <https://github.com/cram2/cognitive_robot_abstract_machine/actions/runs/46863589409/job/143414253784>

## Reviews

- **LucaKro** — changes requested (2026-11-19T00:03:20Z)
  > very nice, thank you!
  > 
  > i also asked my claude for an additional review and it said that because HomogeneousTransformationMatrix2Dimensional is a RigidCoordinateChange (which by contract stays within one space), and EmbeddedPlane equality is frame equality, every SE(2) change between two different frames breaks its own contract, even for coplanar frames like floor and robot_base (see test_the_planes_of_two_frames_are_two_planes)
  > 
  > what do you think, is this worth investigating?
- **ichumuh** — changes requested (2026-11-19T15:21:12Z)
- **ichumuh** — changes requested (2026-11-23T13:05:19Z)
- **ichumuh** — changes requested (2026-11-23T16:57:04Z)
- **ichumuh** — approved (2026-11-30T10:59:58Z)
- **LucaKro** — changes requested (2026-11-30T11:49:23Z)
  > nice, almost done, i only re-reviewed the screw/twist/displacement stuff as simon and you already did a lot of work on the rest 🙏 
  > 
  > My claude says there are tests missing for new behavior of twist, screwaxis and displacement:
  > - ScrewAxis under a change of frame, and that it stays is_normalized;
  > - the reference frame of the result;
  > - that a mismatched child frame raises ReferenceFrameMismatchError through T @ pair.
- **LucaKro** — approved (2026-12-01T14:07:26Z)
  > Nice thank you!
  > 
  > claude had some small comments, but its up to you if you want to fix them in this PR:
  > 
  > Three things:
  > 
  > - The new displacement test builds its expected value with the same frame_change @ displacement.to_transformation() @ frame_change.inverse() as the implementation, so it can't catch a wrong to_transformation(), which also has no test of its own. Could the expected value come from scipy's Rotation.from_rotvec or expm, as in test_twist.py?
  > - to_transformation() takes sqrt(r·r), which has no derivative at r = 0. A symbolic Jacobian through a displacement that doesn't turn would likely come out NaN, unlike the guarded _integrate. 
  > - from_parts compares frames with is not, so a part without a frame next to one with a frame raises. ensure_same_reference_frame would follow the convention elsewhere.
- 61 more reviews without a body or verdict

## 58 review threads, 4 unresolved

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/cartesian_frame_2_dimensional.py:51` _(resolved)_

- **LucaKro**: i dont like the naming, why "space"?
- **AbdelrhmanBassiouny**: what else do you suggest? it is literally a space.
- **AbdelrhmanBassiouny**: **claude**: It is the 2D Euclidean space the frame charts, its EmbeddedPlane. Every coordinate system names its space this way through CoordinateSystem.space, so a 3D frame’s space is its world
- **LucaKro**: alr

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4621698760>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/cartesian_frame_2_dimensional.py:33` _(resolved)_

- **LucaKro**: Hmm i dont understand why the two dimensional frame has a three dimensional frame
- **AbdelrhmanBassiouny**: because it is a derived frame, it lies in a 3D space and it is a plane of a 3d frame in that space.
- **AbdelrhmanBassiouny**: **claude**: The 2D frame’s origin and axes are the 3D frame’s origin, x-axis and y-axis. Without the 3D frame, a 2D frame wouldn’t know where its plane lies in space.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4621746305>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/spatial_types.py` _(resolved, outdated)_

- **LucaKro**: shouldnt this also  have the validity checks from_transformation? this may still be called from outside of from_transformation
- **AbdelrhmanBassiouny**: good point will check, I think validiation should be put at the highest point possible for them to be passed through by the different constructions or factories, this needs to be checked across all other validations we do to make sure nothing skips a validation that it shoul have not.
- **AbdelrhmanBassiouny**: **claude**: Done in 3fc103c0. The constructor checks both frames whenever they’re given, so from_xy_yaw, inverse() and @ raise FramesOnDifferentPlanesError or MirroredPlaneFramesError too, not only from_transformation.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4622197725>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/spatial_types.py` _(resolved, outdated)_

- **LucaKro**: dont we have "_ensure_consistent_frame"? can this somewhow be reused or extended with this check here?
- **AbdelrhmanBassiouny**: will check
- **AbdelrhmanBassiouny**: **claude**: Checked. The plane check lives once, in _ensure_rigid_change_on_one_plane, which the constructor and from_transformation both call. It stays apart from _ensure_consistent_frame: that one checks that two values share one frame, while this one checks that two different frames lie on one plane facing one side. Merging them would give one method two jobs.
- **LucaKro**: okay

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4622205379>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/spatial_types.py` _(resolved, outdated)_

- **LucaKro**: same for planes that are parallel, but not at the same height no?
- **AbdelrhmanBassiouny**: actually between parallel planes is reversible, there's no loss of information, the heights of the plans are all we need and all that changes, the points and lines and curves on these planes weill have the same xy coordinates.
- **AbdelrhmanBassiouny**: **claude**: So the warning in CartesianPoint2Dimensional.transform only covers planes that are not parallel, where the height a rotation produces is lost.
- **LucaKro**: maybe im understanding this wrong, but this sounds like saying "if we save the information then there is no loss of information", but doesnt this apply to all information? 😅
- **AbdelrhmanBassiouny**: Not really, we just say it came from this other space nothing more and we would have the information we need that is the hieght of the plane, unlike projection from 3d space to a plane for example by knowing the 3d space you came from still doesn't give you what you lost
- **AbdelrhmanBassiouny**: similar to how transformation needs to know parent and child frame, here is also the same.
- **LucaKro**: i dont understand how its comparable, the transform carries the parent and child frame, the point in this case doesnt carry the plane it came from no?

also maybe i misunderstood, but this sounds like the height is irrelevant, but if thats the case why does HomogeneousTransformationMatrix2Dimensional in its init throw FramesOnDifferentPlanesError? why is it the case there but not here? 😅 

thank you for taking your time answering my questions 🙏
- **AbdelrhmanBassiouny**: Ok yes it's a bit inconsistent,
However, the point does carry its plane theiugh its reference frame's x-y plane, and the transform gives the target one. Between parallel planes the dropped height is the distance between the planes, which is the same for every point, so the inverse returns the original point unlike projection in general which is in general irreversible. But I think by definition anyway we should treat this also as a projection I guess.
- **LucaKro**: do you think there is a way to fix this consistency? if yes, but you think its out of scope, would you mind opening an issue for it?
- **AbdelrhmanBassiouny**: yes, I told claude to fix it using projection for this:

```python
floor_point = Point2Dimensional(x=1, y=2, reference_frame=floor)
floor_point.transform(shelf_T_floor)   # shelf is parallel to the floor, 1 m higher
# -> FramesOnDifferentPlanesError

# moving onto another plane is an explicit projection:
EmbeddedPlaneProjection(...).project(floor_point.to_point_3_dimensional().transform(...))
```
- **LucaKro**: awesome, thank you!

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4622461816>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/spatial_types.py` _(resolved, outdated)_

- **AbdelrhmanBassiouny**: shouldn't this be related to Line3Dimensional?
- **AbdelrhmanBassiouny**: one can actually create a segment from a Line3Dimensional or vice versa get a Line3Dimensional from a LineSegment3Dimensional. But where is this used currently?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4627915846>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/cartesian_frame_3_dimensional.py` _(resolved, outdated)_

- **AbdelrhmanBassiouny**: why not EmbeddedPlaneRelation?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4629384183>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/cartesian_frame_3_dimensional.py` _(resolved, outdated)_

- **AbdelrhmanBassiouny**: compare_embedded_plane?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4629386734>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/cartesian_frame_3_dimensional.py` _(resolved, outdated)_

- **AbdelrhmanBassiouny**: same

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4629388251>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/coordinate_system.py` _(resolved, outdated)_

- **ichumuh**: shouldn't it be "SpaceGeneric" or "GenericSpace"? "T" is an abbriviation
- **AbdelrhmanBassiouny**: Done

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4629741900>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/spatial_types.py:1857`

- **ichumuh**: not gonna lie, Point3 was much cooler than CartesianPoint3Dimensional, even though the new one is more technical correct i guess. i also feel like it would be super difficult to implement a new space by hand, there are so many new interfaces now
- **AbdelrhmanBassiouny**: Well there wasn't a way to implement spaces till now, but I agree it's not straight forward. I will ask claude if we can make this simpler without losing the correctness, the goal is to allow an image point, image plane, and image transformations to join the family.
- **AbdelrhmanBassiouny**: <img width="1536" height="1152" alt="SpongeBob-a-few-minutes-later-1536x1152" src="https://github.com/user-attachments/assets/7713aaa7-3aab-4fa0-865b-f2f9e2cb2091" />

Simplified..

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4630668094>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/spatial_types.py` _(resolved, outdated)_

- **ichumuh**: put 2d and 3d into different files?
- **AbdelrhmanBassiouny**: Yeah can do
- **AbdelrhmanBassiouny**: Done

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4630677816>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/spatial_types.py:2546` _(resolved)_

- **ichumuh**: a bit weird that quaternion, axis angle and others don't have super long names. but it guess they are only defined in 3d?
- **AbdelrhmanBassiouny**: Yeah I think they are only 3d, and their superclasses have the long names dw haha.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4630726817>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/embedded_plane.py` _(resolved, outdated)_

- **ichumuh**: why not make this explicit? you could also define an arbitrary normal then
- **AbdelrhmanBassiouny**: Will try.
- **AbdelrhmanBassiouny**: we have a normal property and a z-axis can be one.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4630776691>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/coordinate_system.py` _(resolved, outdated)_

- **AbdelrhmanBassiouny**: why we name it a generic axis coordinates and here we require cartesian frame?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4636398653>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/coordinate_system.py` _(resolved, outdated)_

- **AbdelrhmanBassiouny**: I don't like that we take all new fields, I think it is fine if we make the subclasses give us these fields, or we define a field metadata to mark these fields by so we never have to infer those.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4636410020>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/spatial_types.py` _(resolved, outdated)_

- **AbdelrhmanBassiouny**: this can ignore the dimension and just be SymbolicSpatialValue, and the frame GenericCartesianFrame. And subclasses just parameterize the frame to the correct one (no need to created SymbolicSpatialValue3D or 2D) they are just a generic parameter specification difference.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4636453488>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/spatial_types.py` _(resolved, outdated)_

- **AbdelrhmanBassiouny**: after we will have SymbolicSpatialValue[CartesianFrame3Dimensional] I won't like that here we have to specifiy now CartesianFrame3Dimensional twice, one in Vector nd one in SymbolicSpatialValue.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4636469899>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/spatial_types.py` _(resolved, outdated)_

- **AbdelrhmanBassiouny**: the think that I don't like as well here is the dimension information is being duplicated, like saying Vector3Dimensional already means I am using a 3Dimensional space, why do we need to also say CartesianFrame3Dimensional, and also same for SymbolicSpatialValue that will now take that as a parameter as well. We should never repeat ourselves, this will create opportunity for modelling errors.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4636489827>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/spatial_types.py` _(resolved, outdated)_

- **AbdelrhmanBassiouny**: also here same issue, alot of repitition of the 3Dimensional assertions. But atlease here we didnot need to also add a CartesianFrame3Dimensional.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4636500355>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/spatial_types_2_dimensional.py` _(resolved, outdated)_

- **AbdelrhmanBassiouny**: also here the 2D, Planar, is stressed too much and repeated. Maybe we should have a base HomogenousTransformationMatrixInterface that is a SpecialEuclideanGroupAction, and we aitomatically infer in the subclasses from the frame whether it is a Planar group action or a  3D group action? or another better design that stops this repitions and opportunity for modelling errors.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4636521372>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/spatial_types.py` _(resolved, outdated)_

- **AbdelrhmanBassiouny**: shouldn't a SpecialOrthogonalGroupAction be a subclass of SpecialEuclideanGroupAction and Orientation is just a subclass of SpecialOrthogonalGroupAction?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4637098120>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/spatial_types.py` _(resolved, outdated)_

- **AbdelrhmanBassiouny**: the above comment would also solve the problem of repeating these two classes every time.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4637105388>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/spatial_types.py:2158` _(resolved)_

- **AbdelrhmanBassiouny**: can we just inherit from Line without the parameterization, and it will be infered from the field types already?
- **AbdelrhmanBassiouny**: or to be consistent with the others, just say, Line[CartesianFrame3Dimensonal] and then the point type and vector type will be also automatically inferred to be Point3Dimensional and Vector3Dimensional?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4637183062>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/spatial_types.py:1856` _(resolved)_

- **AbdelrhmanBassiouny**: can we just say Point[CartesianFrame3Dimensional] and the vector type will be automatically inferred to be the VectorType that is attached to that frame type which should be only Vector3Dimensional?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4637200977>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/spatial_types_2_dimensional.py` _(resolved, outdated)_

- **AbdelrhmanBassiouny**: can't SpecialEuclideanGroupAction be auto inferred from the fact that this is a Point[CartesianFrame2Dimensional]?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4637228209>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/spatial_types_2_dimensional.py` _(resolved, outdated)_

- **AbdelrhmanBassiouny**: can't the SpecialEuclideanGroupAction be auto inferred from the fact that this is a Vector[CartesianFrame2Dimensional] already?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4637234576>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/spatial_types_2_dimensional.py` _(resolved, outdated)_

- **AbdelrhmanBassiouny**: can't a ValueOnEmbeddedPlane also inherit from SymbolicSpatialValue?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4641300785>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/spatial_types_2_dimensional.py:1` _(resolved)_

- **AbdelrhmanBassiouny**: Actually now that I think about it, why don't we have a SpatialTypesFamily that combines its vector type, point type, and specify the coordinate type, the frame type which is all shared between the types of this familly? Is there a clean way to do that in python?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4641318922>

### `giskardpy/src/giskardpy/motion_statechart/tasks/cartesian_tasks.py` _(resolved, outdated)_

- **AbdelrhmanBassiouny**: why do we have to do `.rotation_matrix` here?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4641331500>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/spatial_types_2_dimensional.py` _(resolved, outdated)_

- **AbdelrhmanBassiouny**: why do we need this class, can't in SpecialEuclideanGroupAction we infer if it is 2 dimensional or 3 and choose the correct HomogenousTransformationMatrix accordingly?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4641393513>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/spatial_types.py` _(resolved, outdated)_

- **AbdelrhmanBassiouny**: since the change type already specifies Homogenoues transformation, maybe we do not need HomogneousCoordinates anymore.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4642869637>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/spatial_types.py` _(resolved, outdated)_

- **AbdelrhmanBassiouny**: can't the change type already be derived from the Vector3Dimensional which is what Point is parameterized with here?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4642898910>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/spatial_types_2_dimensional.py` _(resolved, outdated)_

- **AbdelrhmanBassiouny**: is SpecialEuclideanGroupAction already derivable from the change type HomogenousTransformationMatrix2Dimensional?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4642925471>

### `giskardpy/src/giskardpy/motion_statechart/monitors/cartesian_monitors.py` _(resolved, outdated)_

- **AbdelrhmanBassiouny**: what happens if we didn't specify `.rotation_matrix`?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4642948226>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/coordinate_system.py` _(resolved, outdated)_

- **AbdelrhmanBassiouny**: Should this be bool?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4644985221>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/spatial_types.py` _(resolved, outdated)_

- **AbdelrhmanBassiouny**: what is this? I don't like this as a base class.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4646302991>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/spatial_types.py` _(resolved, outdated)_

- **AbdelrhmanBassiouny**: adding this class for just this method is too much, this method seems general to me, you get a reference frame and coordinates and construct the class, that is general and can move up the interface heirarchy instead of us having to add this class as a base to the implemented subclasses below.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4646330164>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/spatial_types_2_dimensional.py` _(resolved, outdated)_

- **AbdelrhmanBassiouny**: maybe we can move what symbolic axis coordinates does to symbolic spatial value and thus remove this extra base.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4646393208>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/vector.py` _(resolved, outdated)_

- **AbdelrhmanBassiouny**: how many classes have this as a base? and can it be joined with any of the existing interfaces like Vector so we won't need an extra class for this?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4646402733>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/coordinate_system.py` _(resolved, outdated)_

- **AbdelrhmanBassiouny**: can these Any use a type var bound to a base type instead?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4652662789>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/spatial_types.py` _(resolved, outdated)_

- **AbdelrhmanBassiouny**: what do you mean unlike from_constructor_arguments?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4652666993>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/cartesian_frame_3_dimensional.py` _(resolved, outdated)_

- **ichumuh**: shouldn't this return a Vector3?
- **AbdelrhmanBassiouny**: Does it also work on higher dimensional ones? Or do you think for now Vector3 is fine?
- **AbdelrhmanBassiouny**: **Claude:** Half right: `Vector` was too loose, but `Vector3Dimensional` is too narrow, because a numeric vector type in a 3D Cartesian frame is a vector of that frame too. It returns the type of its operands now (`first: GenericVector -> GenericVector`), so `cross_product` of two `Vector3Dimensional` is a `Vector3Dimensional` for a type checker as well (asserted in `static_types.py`). Fixed in 44c4f534.
- **ichumuh**: how is generic vector better? like i said in the other comment, i think it should be a method of Vector3Dimensional

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4665166134>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/cartesian_frame_3_dimensional.py` _(resolved, outdated)_

- **ichumuh**: i don't see the point of this class. you can only transform between different embedded 2d spaces if their normals are parallel. i guess that's technically true but adds a lot of complicated code. why don't you restrict transformations of 2d objects to cases where they have the exact same 2d space? also you accept UNKNOWN without checking, which happens when there are free variables. this doesn't sound safe. forcing the exact same frame would solve that error path
- **AbdelrhmanBassiouny**: This is for explanation, it tells you why the transformation is not possible in this case. Also embedded planes are the xy plane of a 3d frame so they are always derived and never persisted, they do not compar by identity but by equality since semantically all 2d frames or planes that have same normal and space are the same plane by definition.
- **AbdelrhmanBassiouny**: **Claude:** You were right about `UNKNOWN`: it skipped the check exactly where nothing could verify the frames (a frame in no world, or a transformation with free variables). 44c4f534 closes that:

- A planar transformation between frames whose planes are not known now raises `UnknownEmbeddedPlaneRelationError` instead of passing.
- `from_transformation` of a transformation that is not constant reads the relation from its frames; if it has no child frame, it raises too.

I'd keep the plane comparison rather than require the exact same frame: SE(2) between `floor` and `robot_base` is the main use of 2D transforms (navigation), and that is two different frames on one plane. The enum is what tells the caller *why* no planar change exists (different planes vs. mirrored), so it picks the error.
- **ichumuh**: ok, i shouldn't have started my comment with "i don't see the point of this class" :D i did get the point, i'm just not sold on the design decision :D what's the point of making 2d embedded into 3d spaces? 3d is also not embedded into 4d spaces. if we add 4d spaces, do we turn 3d into embedded ones too? and if we add 1d spaces, are they embedded into 2d or 3d spaces?
i think it would be much cleaner if 2d behaves like 3d. your embedded stuff also add checks to every transform, it would be cheaper if we could just check if their spaces are the same.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4665948300>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/motion_vector_pair.py` _(resolved, outdated)_

- **ichumuh**: isn't that our twist class? maybe you haven't merged with main to get luca's prs yet
- **AbdelrhmanBassiouny**: It is implemented by the twist that's the generic interface level for it.
- **AbdelrhmanBassiouny**: **Claude:** Twist implements it. `MotionVectorPair` is the casadi-free part: a pair of vectors (how a body turns, how the origin moves) and how a change of frame moves it, the adjoint action. `Twist`, `ScrewAxis` and `Displacement` are its casadi implementations, so the adjoint action is written once and not per class. Main is merged in now (9f5540e0, with Luca's docs PR #1043).
- **ichumuh**: `MotionVectorPair` is also tricky. i think a twist like thing is only 2 vectors in 3d space. 2d is a 2d vector and 1 float. i'd about other dimensions
- **AbdelrhmanBassiouny**: it's gone.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4665967619>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/coordinate_system.py:283` _(resolved)_

- **ichumuh**: what? smells hacky. you kind of encode into the parent class that there can only be a position and vector subclass
- **AbdelrhmanBassiouny**: This is the homogenous factor, it was named homogenous_weight and was of type int and I felt has_position works better with a type bool because it is only ever 0 or 1.
- **AbdelrhmanBassiouny**: **Claude:** It is the homogeneous-coordinates model itself, not an assumption about subclasses: a value's last homogeneous coordinate is 1 if a change shifts it with the origin (a position) and 0 if it doesn't (an offset/direction). A pose or a twist isn't an `AxisCoordinates` at all; each implements `apply_transformation` its own way. `has_position` only names which of the two homogeneous cases a value is, so a new value type answers one question instead of re-implementing the move.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4666054638>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/coordinate_system.py` _(resolved, outdated)_

- **ichumuh**: weight?
- **AbdelrhmanBassiouny**: Yes has position was named homogenous weight before I changed it, this is a leftover.
- **AbdelrhmanBassiouny**: **Claude:** That was two names for one thing. 44c4f534 uses one: the docstring now says the coordinates are followed by 1 if the value has a position and 0 if not, and the README's and the tests' implementations name that entry `has_position`.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4666068710>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/coordinate_system.py:363` _(resolved)_

- **ichumuh**: why is this a tuple?
- **AbdelrhmanBassiouny**: It is a tuple because I cannot name the axis the subclasses are the ones who names the axis so it is not a keyword like a dictionary for example or an attribute assignment I don't know yet what each coordinate is, it is at the interface level at this level a tuple and the subclasses themselves deal with that it is an internal method that users will never interact with so users will never give a tuple themselves.
- **AbdelrhmanBassiouny**: **Claude:** only implementers do write it. Every new change implements this method (the README's `CropAndResize` does). It's a tuple because it has to carry homogeneous coordinates of any dimension and of any coordinate type, floats or `sm.Scalar`, and the change, not the value, decides what each entry means. The values themselves never expose a tuple: `PixelPoint(u=..., v=...)`.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4666073469>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/coordinate_system.py:362` _(resolved)_

- **ichumuh**: isn't that a transform?
- **AbdelrhmanBassiouny**: Yes but this is clearer here at this level because it is meant for the tuple of coordinates as input. It deals with having to add 0 or 1 at the end of a tuple of coordinates.
- **AbdelrhmanBassiouny**: **Claude:** It's the one primitive a change implements, applied to raw homogeneous coordinates; `apply_transformation` and `@` on a value are built on it. The casadi transformations implement the same method (`spatial_types.py:375`), so there is one code path, not two.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4666074930>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/spatial_types.py` _(resolved, outdated)_

- **ichumuh**: why is operation not https://docs.python.org/3/library/operator.html?
- **AbdelrhmanBassiouny**: Is it always this type or do you also use casadi or symbolic math comparators?
- **AbdelrhmanBassiouny**: **Claude:** It was only a label for the error message, and a bare string was the wrong type for it. 44c4f534 replaces it with the `MathematicalOperation` StrEnum (`MATRIX_MULTIPLICATION`, `DOT_PRODUCT`, `CROSS_PRODUCT`) on `UnsupportedOperationError`. `operator` wouldn't cover it: there is no `operator` function for dot or cross. Applying a change no longer takes an operation argument at all, which also fixes `T @ x` reporting itself as "dot".

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4666139745>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/coordinate_system.py` _(resolved, outdated)_

- **ichumuh**: why does this implement the norm? that's the euclidean norm
- **AbdelrhmanBassiouny**: **Claude:** Agreed that the frame shouldn't implement it. f0712a33 removes `norm` and `distance` from the frames: `Vector.norm()` is the square root of the vector's inner product with itself, the norm any inner product induces, and the kind of frame now only decides the inner product (`CartesianFrame` sums the coordinate products, an affine kind raises). I also corrected our wording in 44c4f534: an affine frame in a Euclidean space does have lengths, through the lengths and angles of its axes; its coordinates alone just don't give them.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4666178557>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/coordinate_system.py` _(resolved, outdated)_

- **ichumuh**: this assumes euclidean space too
- **AbdelrhmanBassiouny**: **Claude:** Gone from the frame in f0712a33: `point.euclidean_distance(other)` is the length of `point - other`, which holds in any normed space. The Euclidean structure enters in exactly one place, `CartesianFrame.inner_product`, and correctly: a Cartesian frame's axes are orthonormal, and in orthonormal coordinates the Euclidean inner product is exactly the sum of coordinate products. A frame on any other kind of space can't be a `CartesianFrame`, and an affine kind of frame raises `FrameMeasuresNoLengthsError` instead of measuring.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4666184190>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/coordinate_system.py` _(resolved, outdated)_

- **ichumuh**: cross product is only defined in 3d space. and again feels out of place for in frames
- **AbdelrhmanBassiouny**: Well frames are what decide these operations afaik because affine frame do not conserve length while both afine and cartesian frames can exist in euclidean space.
- **AbdelrhmanBassiouny**: **Claude:** Agreed on 3D: only `CartesianFrame3Dimensional` implements it; every other kind raises `FrameHasNoCrossProductError`. It stays with the frame because its sign depends on the frame's orientation: the same coordinates give opposite cross products in a right-handed and a left-handed frame, and handedness is a property of the frame, not of the vector. After f0712a33 the frame keeps only the two operations that depend on it: the inner product (its metric) and the cross product (its orientation). Everything else, length and distance included, is computed on the values.
- **ichumuh**: yeah cross product depends on the handedness of the frame, but it is still something that only 3d euclidean space implements. i don't think it makes sense to give every frame cross product just because one space has such a method that depends on the frame. i'd rather have the if-else in the implementation in Vector3Dimensional. 
also look at who else inherits from this. KinematicStructureEntity now has a cross product method. that doesn't make sense

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4666188721>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/coordinate_system.py` _(resolved, outdated)_

- **ichumuh**: inner product also feels out of place in a frame
- **AbdelrhmanBassiouny**: moved to the space class.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4668782904>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/point.py:61` _(resolved)_

- **ichumuh**: do some benchmarking how much slower this gets. there is a lot of casting happening as well as additional checks
- **AbdelrhmanBassiouny**: ok, will do

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4668967099>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/spatial_types.py:2845`

- **LucaKro**: This should doublecheck that the translational and the rotational part have the same reference frame if you just take it from the rotational part

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4738597232>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/spatial_types.py` _(outdated)_

- **LucaKro**: why are these public now? my reason for making them private (that subclasses implement a property with the current name that just calls this private method) still applies imo. now we would have two public properties that return exactly the same, but are not obviously related in that way

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4738629976>

### `domain_models/krrood_spatial_math/src/krrood_spatial_math/spatial_types.py` _(outdated)_

- **LucaKro**: > This re-expression is right for twists and screw axes, but `Displacement` inherits it too, and there it gives the wrong result. A displacement's `translation` is where the origin actually ends up after a finite turn, so the cross-product term isn't enough. Example: a quarter turn about z in frame B, with B's origin at x=1 in frame A. The origin should be displaced by `(1, -1, 0)` in A; this returns `(0, -π/2, 0)`.
>
> Could this method move to `RigidMotionRate`, and `Displacement` get its own? It needs one, since `apply_transformation` is abstract on `CoordinateRepresentation`. For that:
> - **Rotation vector:** `self.rotation_vector.apply_transformation(transformation=transformation)`, as now. Reading it back from a matrix via `.axis_angle` would wrap angles above π.
> - **Translation:** the `.translation` of `transformation @ self.to_transformation() @ transformation.inverse()`. `Displacement` doesn't have that `to_transformation()` yet. It could be built with `HomogeneousTransformationMatrix3Dimensional.from_xyz_axis_angle`, and the docs and tests could use it instead of scipy's `from_rotvec`.
>
> The `(Displacement, VectorPair)` row in `test_a_symbolic_value_is_moved_as_its_kind_of_value_says` would then go. Could it be replaced with a test against that conjugated matrix, for a displacement that both turns and is moved off the origin?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/1019#discussion_r4738715979>

